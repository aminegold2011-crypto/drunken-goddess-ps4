// Error and Result types for the Drunken Goddess Reflux persistence layer.
// Part of the clean-room PS4 port (task d09).
#pragma once

#include <string>
#include <utility>

namespace dg {
namespace save {

enum class ErrorCode {
    Ok = 0,
    IoError,
    NotFound,
    ParseError,
    InvalidEnvelope,
    ChecksumMismatch,
    KindMismatch,
    UnsupportedVersion,
    MigrationMissing,
    MigrationFailed,
    ValidationFailed,
    AlreadyExists,
    Busy,
    Conflict,
};

inline const char* error_code_name(ErrorCode code) {
    switch (code) {
        case ErrorCode::Ok: return "Ok";
        case ErrorCode::IoError: return "IoError";
        case ErrorCode::NotFound: return "NotFound";
        case ErrorCode::ParseError: return "ParseError";
        case ErrorCode::InvalidEnvelope: return "InvalidEnvelope";
        case ErrorCode::ChecksumMismatch: return "ChecksumMismatch";
        case ErrorCode::KindMismatch: return "KindMismatch";
        case ErrorCode::UnsupportedVersion: return "UnsupportedVersion";
        case ErrorCode::MigrationMissing: return "MigrationMissing";
        case ErrorCode::MigrationFailed: return "MigrationFailed";
        case ErrorCode::ValidationFailed: return "ValidationFailed";
        case ErrorCode::AlreadyExists: return "AlreadyExists";
        case ErrorCode::Busy: return "Busy";
        case ErrorCode::Conflict: return "Conflict";
    }
    return "Unknown";
}

struct Error {
    ErrorCode code = ErrorCode::Ok;
    std::string message;

    bool ok() const { return code == ErrorCode::Ok; }
    static Error none() { return Error{}; }
    static Error make(ErrorCode c, std::string m) {
        Error e;
        e.code = c;
        e.message = std::move(m);
        return e;
    }
};

// Minimal C++17 expected-like type. No exceptions are thrown by the API;
// callers must check ok() before reading value().
template <typename T>
class Result {
public:
    static Result success(T value) {
        Result r;
        r.ok_ = true;
        r.value_ = std::move(value);
        return r;
    }

    static Result failure(Error error) {
        Result r;
        r.ok_ = false;
        r.error_ = std::move(error);
        return r;
    }

    static Result failure(ErrorCode code, std::string message) {
        return failure(Error::make(code, std::move(message)));
    }

    bool ok() const { return ok_; }
    explicit operator bool() const { return ok_; }
    const T& value() const { return value_; }
    T& value() { return value_; }
    T take() { return std::move(value_); }
    const Error& error() const { return error_; }

private:
    bool ok_ = false;
    T value_{};
    Error error_{};
};

template <>
class Result<void> {
public:
    static Result success() {
        Result r;
        r.ok_ = true;
        return r;
    }

    static Result failure(Error error) {
        Result r;
        r.ok_ = false;
        r.error_ = std::move(error);
        return r;
    }

    static Result failure(ErrorCode code, std::string message) {
        return failure(Error::make(code, std::move(message)));
    }

    bool ok() const { return ok_; }
    explicit operator bool() const { return ok_; }
    const Error& error() const { return error_; }

private:
    bool ok_ = false;
    Error error_{};
};

}  // namespace save
}  // namespace dg
